import type { NextConfig } from "next";
const portfolioOnly=process.env.NEXT_PUBLIC_PORTFOLIO_ONLY==="true";
const config:NextConfig=portfolioOnly?{
  output:"export",trailingSlash:true,poweredByHeader:false,
  basePath:process.env.NEXT_PUBLIC_PORTFOLIO_BASE_PATH||"",
}:{
  output:"standalone",poweredByHeader:false,
  async rewrites(){
    const upstream=process.env.API_UPSTREAM||"http://127.0.0.1:8000";
    return [{source:"/api/:path*",destination:upstream+"/api/:path*"}];
  },
};
export default config;
